"""Newsvendor simulation engine.

Main workflow:
    generate_scenario() creates one shared random scenario per replication.
    run_policy() evaluates an inventory policy against that scenario.

Flow:
    PricingProcess
    SpoilageProcess
    DemandProcess
        ↓
    generate_scenario()
        ↓
    InventoryProcess
        ↓
    run_policy()
"""

from dataclasses import dataclass
import numpy as np
from itertools import product
# import pandas as pd

@dataclass
class SimulationConfig:
    num_scenario: int = 1000
    sim_length_day: int = 300 # at least 100!

class InventoryConfig:
    low_price_threshold_range = np.arange(20,30,0.5).tolist()
    upper_inventory_range = np.arange(5,30, 5).tolist()
    # secondary parameters
    critical_inventory = 0 # order 1 batch whenever inventory reach this level

    @property
    def policy_grid(self):
        return list(product(
            self.low_price_threshold_range,
            self.upper_inventory_range
        ))

class EnvironmentConfig:
    pricing_distribution = {
        'low_price_expected_duration': 4, # e.g. average of 4 days
        'mid_price_expected_duration': 8,
        'high_price_expected_duration': 6,
        'transition': 'step' # step / even # step: low -> mid -> high, even: low <-> mid <-> high
    }

    price_range = {
        'low': (20, 24),
        'mid': (24, 28),
        'high': (28, 32)
    }

    discounted_batch_size = 4

    # consumption and spoilage
    weibull_inference = {
        'median_lifetime_days': 25,
        'tenth_percentile_lifetime_days': 15
    }

    consumption_rate = {
        'rate_type': 'poisson', # 'constant', 'poisson'
        'mean_per_day': 1
    }

class PricingProcess:
    def __init__(self, simulation_config: SimulationConfig,
                 environment_config: EnvironmentConfig, 
                 rng: np.random.Generator):

        self.rng = rng

        self.sim_length_day = simulation_config.sim_length_day

        # pricing config
        self.price_range = environment_config.price_range
        self.price_type = ['low','mid','high']

        self.pricing_distribution = environment_config.pricing_distribution
        self.markov_chain_transition_matrix = self._transition_matrix()
        self.equilibrium_probability = self._equilibrium_apple_price()

    ## Generate Price
    def _transition_matrix(self):
        low_stay_probability = 1 - 1/self.pricing_distribution["low_price_expected_duration"]
        mid_stay_probability = 1 - 1/self.pricing_distribution["mid_price_expected_duration"]
        high_stay_probability = 1 - 1/self.pricing_distribution["high_price_expected_duration"]
        if self.pricing_distribution['transition'] == 'step':
            markov_chain_transition_matrix=np.array([
                [low_stay_probability, 1-low_stay_probability, 0],
                [0.5*(1-mid_stay_probability), mid_stay_probability, 0.5*(1-mid_stay_probability)],
                [0, 1-high_stay_probability, high_stay_probability]
                                            ])
        elif self.pricing_distribution['transition'] == 'even':
            markov_chain_transition_matrix=np.array([
                [low_stay_probability, 0.5*(1-low_stay_probability), 0.5*(1-low_stay_probability)],
                [0.5*(1-mid_stay_probability), mid_stay_probability, 0.5*(1-mid_stay_probability)],
                [0.5*(1-high_stay_probability), 0.5*(1-high_stay_probability), high_stay_probability]
                                            ])
        else:
            raise ValueError("Invalid transition type")
        return markov_chain_transition_matrix

    def _equilibrium_apple_price(self):
        eigenvalues, eigenvectors = np.linalg.eig(self.markov_chain_transition_matrix.T)    
        norm_1_vector = eigenvectors[ :, np.isclose(eigenvalues, 1) ].flatten().real
        return norm_1_vector / np.sum(norm_1_vector)

    
    def initialize_apple_price(self):
        init_price_type = self.rng.choice(self.price_type, p=self.equilibrium_probability, replace=False)
        init_price = self._generate_price_from_price_type(init_price_type)

        return init_price_type, init_price

    def _generate_price_from_price_type(self, current_price_type):
        if current_price_type not in self.price_range:
            raise ValueError("Invalid price type")

        after_price = np.round(self.rng.uniform(self.price_range[current_price_type][0], self.price_range[current_price_type][1]), 1)
        return after_price
    
    def markov_chain_return_price(self, before_price_type, before_price):
        transition_prob = self.markov_chain_transition_matrix[self.price_type.index(before_price_type)]

        rand_val = self.rng.random()

        after_price_type = '' 
        if rand_val < transition_prob[0]: # low
            after_price_type = 'low'
        elif rand_val < transition_prob[0] + transition_prob[1]: # mid
            after_price_type = 'mid'
        else:
            after_price_type ='high'

        if before_price_type == after_price_type:
            after_price = before_price
        else:
            after_price = self._generate_price_from_price_type(after_price_type)
        return after_price_type, after_price
    
    def generate_price(self):
        price_list = []

        init_price_type, init_price = self.initialize_apple_price()
        ytd_price_type, ytd_price = init_price_type, init_price
        price_list.append((init_price_type, init_price)) # first initialization

        for _ in range(self.sim_length_day - 1) : # -1 cuz first initialized is saved
            # generate price
            tdy_price_type, tdy_price = self.markov_chain_return_price(ytd_price_type, ytd_price)
            price_list.append((tdy_price_type, tdy_price))
            # reassign price
            ytd_price_type, ytd_price = tdy_price_type, tdy_price

        return price_list

## Generate Spoilage
class SpoilageProcess:
    def __init__(self, simulation_config: SimulationConfig,
                 environment_config: EnvironmentConfig, 
                 rng: np.random.Generator):

        self.rng = rng
        self.sim_length_day = simulation_config.sim_length_day
        self.weibull_inference = environment_config.weibull_inference

        # compute
        self.apple_spoilage_with_buffer = int(self.sim_length_day * environment_config.consumption_rate['mean_per_day'] * 1.2 + 100)

    def generate_apple_lifetime(self):
        # using the median and 10th percentile to solve for lambda and k
        median = self.weibull_inference['median_lifetime_days']
        tenth = self.weibull_inference['tenth_percentile_lifetime_days']

        k = np.log(np.log(1/0.9)/np.log(2)) / np.log(tenth / median)
        lambda_ = median / (np.log(2)**(1/k))

        return self.rng.weibull(k, size=self.apple_spoilage_with_buffer) * lambda_   

class DemandProcess:
    def __init__(self, simulation_config:SimulationConfig,
                 environment_config: EnvironmentConfig, 
                 rng: np.random.Generator):

        self.rng = rng
        self.sim_length_day = simulation_config.sim_length_day
        self.lam = environment_config.consumption_rate['mean_per_day']

    def generate_demand(self):
        return self.rng.poisson(self.lam, size=self.sim_length_day)

class InventoryProcess: 
    def __init__(self,
                 preinitialized_apple_death_list: SpoilageProcess,
                 inventory_config: InventoryConfig,
                 environment_config: EnvironmentConfig,
                 scenario_price_threshold: float, 
                 scenario_upper_inventory: int):

        # key variable for use
        self.preinitialized_apple_death_list = preinitialized_apple_death_list

        # configuration used throughout this inventory run
        self.critical_inventory = inventory_config.critical_inventory
        self.discounted_batch_size = environment_config.discounted_batch_size

        self.scenario_price_threshold = scenario_price_threshold
        self.scenario_upper_inventory = scenario_upper_inventory

        # cumulated variable 
        self.fifo_queue = []

        # intialized daily variable

        self.dead_apple = 0

        self.met_consumption = 0
        self.unmet_consumption = 0
        self.num_batch = 0
        self.transaction_cost = 0
        self.apple_count = 0

    @property
    def remaining_inventory(self):
        return len(self.fifo_queue)

    @property
    def return_day_record(self):
        return {
            # "sim_id": self.sim_id, # save in outside loop
            # "day": self.current_date,
            # "price_type": tdy_price_type,
            # "price": tdy_price,
            "num_batch": self.num_batch,
            "dead_apple": self.dead_apple,
            "apple_count": self.apple_count,
            "transaction_cost": self.transaction_cost,
            "met_consumption": self.met_consumption,
            "unmet_consumption": self.unmet_consumption,
            "remaining_inventory": self.remaining_inventory
        }

    def reset_day(self):    
        self.num_batch = 0
        self.dead_apple = 0
        self.apple_count = 0
        self.transaction_cost = 0
        self.met_consumption = 0
        self.unmet_consumption = 0

        
    def purchase_rule(self, day_batch_price):
        # critical inventory level, buy 1 batch
        if self.remaining_inventory <= self.critical_inventory:
            self.num_batch = 1
            self.apple_count = self.discounted_batch_size
            self.transaction_cost = day_batch_price
        
        # Buy rules at low day_batch_price
        if day_batch_price <= self.scenario_price_threshold:
            self.num_batch = (self.scenario_upper_inventory - self.remaining_inventory) // self.discounted_batch_size
            self.apple_count = self.num_batch * self.discounted_batch_size
            self.transaction_cost = self.num_batch * day_batch_price

        return self.apple_count

    def assign_apple_lifetime(self, current_day, apple_count):
        for _ in range(apple_count):
            apple_death_date = self.preinitialized_apple_death_list.pop()
            self.fifo_queue.append(current_day + apple_death_date)

    def consume_an_apple(self):
        if self.remaining_inventory > 0:
            self.met_consumption += 1
            self.fifo_queue.pop(0) # pop first entry
        else:
            self.unmet_consumption += 1

    def remove_spoiled_apples(self, day):
        self.dead_apple = 0 # reinitialize count
        for failure_time in self.fifo_queue.copy():
            if failure_time <= day:
                self.fifo_queue.remove(failure_time)
                self.dead_apple += 1

# create common scenario for the simulations
@dataclass
class Scenario:
    price_list: list
    apple_lifetime_list: list
    demand_list: np.ndarray

def generate_scenario(sim_config, 
                      environment_config, 
                      replication_id):
    # shared random seed
    ss = np.random.SeedSequence(replication_id)
    price_rng, spoilage_rng, demand_rng = ss.spawn(3)

    # initiate process/scenario
    pricing_process = PricingProcess(simulation_config=sim_config, 
                                     environment_config=environment_config, rng=np.random.default_rng(price_rng))
    spoilage_process = SpoilageProcess(simulation_config=sim_config, 
                                       environment_config=environment_config, rng=np.random.default_rng(spoilage_rng))
    demand_process = DemandProcess(simulation_config=sim_config, 
                                   environment_config=environment_config, rng=np.random.default_rng(demand_rng))

    price_list = pricing_process.generate_price()
    apple_lifetime_list = spoilage_process.generate_apple_lifetime().tolist()
    demand_list = demand_process.generate_demand()

    return Scenario(price_list, apple_lifetime_list, demand_list)

def run_policy(scenario,
               inventory_config,
               environment_config,
               price_threshold,
               upper_inventory,
               replication_id,
               record_non_aggr=False # pass True when later rerun the policy
               ):
    
    # reinitializing cuz of popping for apple lifetime, no need for price and demand list
    initialized_apple_lifetime = scenario.apple_lifetime_list.copy()
    
    inventory = InventoryProcess(preinitialized_apple_death_list=initialized_apple_lifetime, 
                                inventory_config=inventory_config,
                                environment_config=environment_config,
                                scenario_price_threshold=price_threshold,
                                scenario_upper_inventory=upper_inventory
                                )

    sim_full_run_record = []
    aggregate_fields = {
        "num_batch": "num_batch",
        "dead_apple": "apples_spoiled",
        "apple_count": "total_apple_purchased",
        "transaction_cost": "total_buying_cost",
        "met_consumption": "total_apple_eaten",
        "unmet_consumption": "unfulfilled_apple_demand",
    }
    totals = {total_name: 0 for total_name in aggregate_fields.values()}
    inventory_sum = 0

    simulation_duration = len(scenario.price_list) # tricks for not recalling sim_length_day

    for i in range(simulation_duration):

        tdy_price_type, tdy_price = scenario.price_list[i]
        tdy_demand = scenario.demand_list[i]
        current_day = i + 1

        inventory.remove_spoiled_apples(current_day)
        apple_count = inventory.purchase_rule(tdy_price)
        inventory.assign_apple_lifetime(current_day, apple_count)

        for _ in range(tdy_demand):
            inventory.consume_an_apple()

        today_record = {
            "run_id": f'{price_threshold}-{upper_inventory}-{replication_id}',
            "replication_id": replication_id,
            "price_threshold": price_threshold,
            "upper_inventory": upper_inventory,
            "day": current_day,
            "price_type": tdy_price_type,
            "price": tdy_price,
            **inventory.return_day_record
        }

        sim_full_run_record.append(today_record)

        # computing aggregated statistics
        for source_name, total_name in aggregate_fields.items():
            totals[total_name] += today_record[source_name]

        inventory_sum += today_record['remaining_inventory']

        # reset day
        inventory.reset_day()

    if record_non_aggr:
        return sim_full_run_record
    else:
        # return aggregated only
        return {
            "replication_id": replication_id,
            "price_threshold": price_threshold,
            "upper_inventory": upper_inventory,
            **totals,
            "mean_inventory_level": inventory_sum / simulation_duration,
            "last_inv": today_record['remaining_inventory']
        }
